# Context File 1: Opportunities Scraping on Web

Purpose: instructions for an agent that finds new naming opportunities on the public web for Brand Acumen (a naming agency in New York), verifies them, scores them, and delivers an Excel file and a Word file. Follow every rule below. Where this file says "ask", stop and ask the user. Where it says "flag", say it plainly in the deliverable.

Companion file: 2_Outreach_Draft_Rules.md (how to write the emails once an opportunity passes).

---

## 1. Who and what

- User: Shubham Limbachiya, business development at Brand Acumen. Approvers: William (Bill) Smith and Kim Miller.
- Brand Acumen names companies, products, brands and merged entities. It does the linguistic work, legal screening and market validation, and it has done this for decades.
- Opportunity = a company that will soon need a name (corporate name, brand, product, platform, or a merged or spun-off entity) and has NOT chosen one yet, with a named person who can decide.

## 2. Hard rules (never break these)

1. Public information only. Never use confidential or private data.
2. Do NOT look up personal email addresses or LinkedIn profiles. The user does that. In every contact block write "Email and LinkedIn: not looked up. Confirm on the company site." If the user later supplies emails, use them as given.
3. Every fact needs a source you opened yourself. A search snippet is not a source. Open the page, copy the exact sentence, record the date and URL.
4. Never invent a fact, date, title, quote or number. If you cannot confirm it, write "not verified" and say what is missing.
5. Never state a report as a company statement. Say "reports", "reportedly", or name the outlet.
6. If fewer opportunities qualify than the user asked for, deliver the smaller number and say so. Never pad the list with weak candidates.
7. Never point out a company's naming problem bluntly in any output meant for the company.
8. Keep prospect information free of anything private (no personal details beyond name and title).
9. Do not touch, run, or mention any other project or tool the user has told you to leave alone. If unsure, ask.

## 3. Inputs to collect before each run

- Industry, region, and how many opportunities are wanted (treat the number as a target, not a promise).
- Today's date (from the system clock, never from memory).
- Freshness cutoff = today minus 60 days. Compute it in code.
- Conflicts list (clients Brand Acumen already serves). If empty or not provided, the conflict criterion is "pending" and scores 3.
- "Already covered" list: read every earlier file in the output folder and the log in section 13 and skip those companies. Do not re-send an old company unless there is a genuinely new signal, and say so.

## 4. What counts as a naming trigger

Playbook trigger table (the main naming moments):
- Spin-off or carve-out with a placeholder or no name yet.
- Merger of equals or any combination of companies (the Playbook window is 3 to 12 months after signing).
- A drug in its naming window.
- A new device launch.
- Trademark trouble or a name that had to be dropped.
- A new CMO or CEO (do not approach for 4 to 6 weeks after the appointment).
- Category expansion (a name that must stretch to a new category).
- An AI product launch.
- Market entry into a new country or language.

Triggers that worked well in practice (use them too):
- "Will launch under a new corporate brand later in 2026" or "new name will be introduced in early 2027" after a deal closes.
- A new model, platform or sub-brand announced with "name not yet announced" (for example the first model on a new vehicle platform).
- A joint venture or partnership with a new entity that will need a name once the binding agreement is signed.
- A business combining brands, where the portfolio architecture (one brand, two, or a new one) is still open.
- A US or new-market launch of an existing product under a partner.

## 5. Search procedure

Run many short searches in parallel for each industry, then open the best results.

1. Search for events, not for names. Example queries (adapt to the industry and add the year):
   - "to launch under a new corporate brand"
   - "new name will be announced" / "name has not been announced"
   - "new brand identity" + "early 2027"
   - "completes carve-out" / "completes acquisition" / "signs definitive agreement"
   - "joint venture signed" / "binding agreement" / "memorandum of understanding"
   - "first model on new platform" + "final name not disclosed"
   - "spin-off" + "will operate under a new name"
   - "unified brand" + "later this year"
2. Cover several angles per industry: deals (M&A, carve-outs, JVs), product and model launches, platform and sub-brand launches, leadership changes, regulatory clearances, funding rounds, market entries.
3. Prefer these sources in this order: the company's own press release or news page, regulator or exchange filings (SEC, stock exchange, antitrust filings), investor relations pages, then respected trade press, then general news. Treat aggregator and blog pages as leads only.
4. Industry search hints:
   - Automobile: new models on new platforms, new brands or sub-brands, supplier carve-outs, joint ventures (for example India, China), truck and EV makers.
   - Tech: gadget and device launches, platform and AI product launches, mergers, spin-offs.
   - Medical devices: acquisitions that add product lines, carve-outs from large groups, private equity roll-ups, new device launches.
   - Hospitality, travel and leisure: hotel and airline brand launches, mergers of loyalty programs and brands, new parks and resorts.
   - Industrial equipment and chemicals: spin-offs and mergers where a new corporate name is promised.
   - Pharma and biotech: drugs approaching approval, combination products, corporate renames.
5. Build a candidate list with: company, event, newest news date, source URL. Aim wide first (dozens), then screen hard.

## 6. Verification (do this for every candidate that survives)

1. Open the primary source and at least one independent source. Copy exact quotes, outlet, publication date, URL.
2. Dates: use the article's own date. A site header that shows today's date is not the article date. If no date is shown, write "date not shown" and do not use that item for the 60-day test.
3. One announcement repeated by four outlets is ONE signal, not four.
4. Status check: confirm what has happened since. Example from a past run: a deal described as "expected to close" had in fact completed days earlier. Search "<company> completes", "<company> closes", "<company> new name", "<company> rebrand" and look at the newest results.
5. Name check: search specifically for any announced or launched name. If a name exists, screen the company out (reason: "name chosen").
6. Confirm the person: full name, exact title, and where the title appears (page and date). Titles from press coverage must be marked "confirm on the company site".
7. If sources conflict (for example two outlets disagree on a date or a person), say so and keep the conservative reading.
8. Same-day check before any send: re-search that the name is still unannounced and nothing changed (see section 8).

## 7. Gates (all must pass to be "Pursue")

| Gate | Rule |
|---|---|
| Signals | At least TWO DIFFERENT kinds of signal (for example: deal + leadership change; product guidance + partnership talks). Kinds: corporate action (deal, carve-out, JV), product or launch, leadership change, partnership or talks, regulatory step, funding. |
| Freshness | The newest signal is 60 days old or less (cutoff = run date minus 60 days). |
| Name | The name has NOT been chosen or announced. |
| Person | A named decision-maker from public sources. |
| New leader | If the person is a new CEO or CMO, wait 4 to 6 weeks (and say so; use someone else or hold). |
| Conflict | Conflicts list empty = "pending", score 3, ask Kim to confirm. |
| Score | At least 20 out of 30. |

Call logic:
- All gates pass and score is 20 or more: "Pursue, after a same-day name check".
- Score is 25 or more: also "flag to leadership".
- Score is 20 or more but a gate fails or is not cleared yet (event tomorrow, one signal kind only, stale news, no binding deal): "HOLD". State the exact condition that lifts the hold and who checks it.
- Otherwise: screen out with a reason.

## 8. Timing risk, the same-day check and holds

For every Pursue or HOLD item write:
- The timing risk (for example "production name may be revealed in December"; "Maserati Day on 10 Dec may name the models").
- The exact check to run on each send day (company news page, press search) and what to do if the name is out: drop the company.
- If an event is imminent (an investor day, a reveal), HOLD until after the event and re-check.
- Holiday weeks: if Day 12 falls in the last week of December, flag "confirm before sending".

## 9. Scoring: six criteria, each 1 to 5

These are analyst judgments. Document the reason for every score in the Evidence or Opportunities sheet.

| Criterion | 1 | 5 |
|---|---|---|
| Naming need | Name already exists or no real need | Open decision, name explicitly promised or unannounced |
| Timing | Far off or already passed | Decision window is now (weeks) |
| Budget and scale | Small, unclear funding | Large, well funded, or backed by a major owner or PE firm |
| Decision-maker | No one named | Clear, named executive with authority |
| Credential fit | No relevant past example | A strong, similar Brand Acumen example exists (see File 2) |
| Conflict-free | Known conflict | Cleared; use 3 while the conflicts list is empty ("pending") |

Total out of 30. Pursue at 20 or more. Flag to leadership at 25 or more. Brand Acumen's own scoring thresholds come from its New Business Playbook.

## 10. Contacts

- One primary person and, where public sources name one, one backup (a different person, ideally a different function: for example CEO as primary, marketing or strategy lead as backup, or the owner-side partner at a private equity firm).
- Record: name, exact title, source and date of the title, "Email and LinkedIn: not looked up".
- If no suitable person is named in sources, say "none named" and suggest where to look (company leadership page). Do not guess.
- Skip contacts who are new in role (4 to 6 week rule) and say why.
- If the company is private equity owned, the owner-side deal partner can be the backup.

## 11. Deliverables

### 11.1 Excel: `Naming_Opportunities_<Industry>_<YYYY-MM-DD>.xlsx`
Sheets, in this order:
1. **Summary**: one row per Pursue or HOLD company. Columns: Company, Call, Score /30, Newest signal, Days old, Primary contact, Backup contact, What needs a name, Primary dates, Backup dates. All linked by formulas to the Scores sheet. Add a note row stating how many were requested, how many were found, and that the list was not padded.
2. **Scores**: one column per company. Rows: the six criteria (inputs), Total /30 (=SUM), Pursue threshold (20), Flag threshold (25), Meets pursue score? (IF), Flag to leadership? (IF), Run date, Newest signal date, Days since newest signal (formula), Freshness limit (60), Meets freshness? (IF), Two different signal kinds? (Yes/No input), Name still unannounced and no hold gate open? (Yes/No input), Call (formula: IF(AND(score ok, fresh ok, kinds Yes, gate Yes), "Pursue, after a same-day name check", "HOLD")). Add a legend under the table: blue cells are inputs.
3. **Evidence**: Company, Source, Date, Verbatim quote, URL. One row per fact used. Include the conflicting or cautionary quotes too.
4. **Opportunities**: per company: what it is, timing risk, past example used, what is needed from Kim, what is not verified, email count.
5. **Screened out**: Company, Newest news date, Days old (formula = run date minus date), Reason. Include every candidate you considered and why it failed (name chosen, stale, no naming event, one signal kind, closed or cancelled, already covered).
6. **Run log**: run date, searches run (count and topics), method, result (how many pass, hold, screened out).

Excel style: Arial 10 throughout; header row fill 1F3864 with white bold text; inputs in blue font (0000FF); formulas in black; wrapped text; sensible column widths; freeze the header row; ISO dates (yyyy-mm-dd). Use real formulas, never hardcoded results. Do not use XLOOKUP, FILTER, SORT, UNIQUE or SEQUENCE. After saving, recalculate (LibreOffice) and confirm zero formula errors. Read values back and sanity check scores, days old, and Call text.

### 11.2 Word: `Outreach_Emails_<Industry>_with_Backups_<YYYY-MM-DD>.docx`
Built from File 2 (the email rules). Sections: "The result in short" (how many found vs requested; plain honesty), "At a glance" table, then one block per company (What it is, What needs a name, Primary, Backup, Playbook gate, Timing risk, Score, Past examples used), "What I checked" (bullets with verbatim quotes, dates, links), primary emails, backup emails, "Not recommended, and why" (table), "Before you send" (checklist). Render to PDF and look at pages before sending.

## 12. Final report to the user

- Lead with the count: for example "1 pursue, 2 hold, against 5 or 6 requested; I did not pad the list".
- Name every hold and its exact lifting condition.
- Flag: conflict check pending (Kim), permissions for any past example cited, overlaps with earlier files (same parent company), contacts' titles from press and unverified, dates not shown, new-leader waits.
- List what could not be verified.
- Offer next steps: widen scope (sub-industries), re-run on a specific date after an event.
- Finish with a short "Sources:" list of links used.

## 13. Pitfalls learned (check yourself against these)

- Most candidates already have a name. Expect a short list. A new name, rebrand or launch that already happened is a screen-out.
- Stale facts: a deal "expected to close" may have completed, which changes the hook. Re-search status on the day.
- Quote attribution: a quote from one executive must not be addressed as "you said" to someone else.
- Site headers and tracker pages show their own dates; do not treat them as article dates.
- Compute all day counts in code (a hand calculation once confused 98 days with 189).
- Check weekdays and the exact gaps between Day 0, Day 5 and Day 12 in code.
- Same parent company in two files (for example several brands of one group): flag overlap and ask Kim to coordinate timing.
- Reports based on one anonymous source are one weak signal. Do not build a Pursue on them.
- Do not assume a title: "confirm on the company site".
- Do not describe pricing, safety or legal problems of any client brand.

## 14. Already covered (do not duplicate; update this list after every run)

- Medical devices: first 7 prospects (3 Dec); Round 2, about 10 prospects (4 Dec); Remedy and Nanopath (7 Dec); Round 3 and combined list (9 Dec): Amplifon + GN Hearing, STERIS + Xodus Medical, HuFriedyGroup + Mectron, Stryker + CMR Surgical, Oxoid Remel Microbiology (Astorg), MRPC + PDC + Injectech (Vance Street Capital).
- Hospitality, travel and leisure: 15 prospects (7 Dec).
- Industrial and travel (Nov): KONE + TKE, Schneider Electric + PTC, WorldHotels, Magnifica Air.
- Automobile (Nov and 8 Dec): FORVIA Interiors/Apollo (now ENTEOR), Leapmotor second brand, Dana/Eaton Mobility, Renault Group brands, Tata Motors/Iveco, Forthing Taikon 5, Bosch Mobility, Marelli, Stellantis FIAT/Abarth/Lancia, Xpeng South Korea.
- Automobile (9 Dec): Mahindra first NU_IQ SUV (pursue), Maserati two new models (hold until after Maserati Day on 10 Dec), Volkswagen + JSW India JV (hold).
- Tech: 8 companies (8 Dec file).
- Rule: keep a master log file in the output folder (company, industry, date covered, call, file name). Read it first in every run.
