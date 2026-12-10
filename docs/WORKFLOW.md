# Workflow options (and why this build uses what it uses)

## Recommended
**Python core + Excel review + Word drafts**, run on your computer or GitHub Actions, with an optional Flask wrapper
for a shared web page. Reasons: it costs nothing, scraping needs long-running Python, and the human review step is
already a spreadsheet, so the whole thing can be stateless.

```
domain --> collect (news RSS, GDELT, wires, ClinicalTrials.gov, SEC) --> open pages --> detect signals
      --> verify (quote, 2 kinds, freshness, conflicts, new-leader wait, dispute) --> contact (from sources only)
      --> past example (only if similar) --> score (6 criteria) --> EXCEL  ==> you review and set Approve
EXCEL (approved rows) --> Word: tables on top, per company: proof, why, person, story and checks, Day 0 / Day 5 / Day 12, send log
```

## Options compared (free-tier facts from public docs, checked 30 Nov 2026)

| Option | Fit | Why / why not |
|---|---|---|
| Your computer (Python) | Best | Free, no time limit, full network access. |
| GitHub Actions (workflow_dispatch) | Good for runs and teammates | Standard runners are free on public repositories; private repos get 2,000 minutes a month on GitHub Free. Scheduled workflows in public repos are disabled after 60 days without repo activity. Output is a downloadable artifact. https://docs.github.com/en/billing/concepts/product-billing/github-actions |
| Flask wrapper on Vercel | OK for short runs only | Hobby functions max out at 300 s; Hobby is limited to non-commercial personal use per Vercel's fair-use rules, so check that Brand Acumen use qualifies. https://vercel.com/docs/functions/limitations and https://vercel.com/docs/plans/hobby |
| Streamlit Community Cloud | Good UI, free | Free for public GitHub repos; apps sleep after about 12 hours without traffic and have modest resource limits. https://docs.streamlit.io/streamlit-community-cloud/get-started/manage-your-app |
| Hugging Face Spaces | Not recommended now | Docs list CPU Basic as free, but forum reports from mid-2026 say enforcement differs (accounts told to upgrade). https://huggingface.co/docs/hub/en/spaces-overview |
| n8n | Possible, not needed | Free only self-hosted (Community edition). The Execute Command node (how it would call Python) is not on n8n Cloud and is disabled by default since 2.0. Easier: n8n HTTP Request node calling the Flask wrapper. https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.executecommand |
| Zapier | Not suitable | Free plan is 100 tasks a month and Code by Zapier has 1 second of included runtime per step: too short to scrape. https://zapier.com/pricing |
| LangGraph | Not needed for v1 | The library is MIT and supports human-in-the-loop interrupts, but our human step is the Excel. The hosted Agent Server needs a licence key. Worth adding later only if you want an LLM agent loop. https://docs.langchain.com/oss/python/langgraph/human-in-the-loop |
| Apollo (optional) | Add later | API access is included on all plans; People API Search uses no credits but needs a master key and returns no emails; enrichment uses credits. https://docs.apollo.io/reference/people-api-search.md |

## Free data sources used
- Google News RSS search feed (about 100 items per search, no summary, links go through Google News).
- Bing News RSS (`/news/search?q=...&format=rss&qft=sortbydate="1"`): newest first, links unwrap to the real article.
- GDELT DOC 2.0 (no key; I treat it as one request per 5 seconds).
- Press-release RSS feeds you list in data/feeds.txt.
- ClinicalTrials.gov API v2 (no key; cursor paging with nextPageToken).
- SEC EDGAR (declare a User-Agent; at most 10 requests per second). https://www.sec.gov/edgar/searchedgar/accessing-edgar-data.htm
- openFDA (240 requests per minute and 1,000 per day per IP without a key) for the optional drug-name check.

## How you can check whether it works (in order)
1. `python -m naming_radar selftest` (192 tests, no internet).
2. `python -m naming_radar demo` and open the two files in output/ (synthetic data).
3. `python -m naming_radar selftest --live` on your computer.
4. `python -m naming_radar find --domain pharma --days 14` (add `--scope us` for a quick run, `--budget 240` to cap the search time); open the Run log sheet first, then 3 rows: click every source link.
5. Approve one row, run `draft`, read the three emails, edit in your own voice.
   End Of Year Outreach is optional: before `draft`, add a column named `EOY` (header in row 4 of Opportunities) and type `Yes` on the approved companies that should get it. No EOY column, or any value other than Yes, means normal emails.
Compare the first live result with what I found by hand for the same domain; differences show what the rules miss.

## Known weak spots (be sceptical of these)
- Company and product names are guessed from headlines with rules, not an NLP model. The Excel marks them "confirm".
- Google News links are often opaque (only the headline can be checked, and the row says so). Bing News links carry the real address, so v2 adds Bing to read more pages.
- The free public AI model (no key) is best effort and was seen answering HTTP 402/503; a free Gemini, Groq or OpenRouter key is the dependable route.
- AI triage and wording help are optional and fact-checked by code, but they are a free model's reading: the human review in Excel stays the real gate.
- Paywalled and JavaScript pages return no text.
- Budget scores default to 3 when the source gives no amount.
- Scores are estimates; the Playbook's final call is yours and leadership's.
