# 2026-11-20 — Phase 3: AI enrichment (Cortex)

**Goal:** Enrich the CORE views with Snowflake Cortex AI: sentiment and topics for reviews and news, price and offer extraction from web pages, and weekly summaries. Results are materialized incrementally, so each row is scored once.

### Done
1. **Trial account blocked Cortex.** On account `EUJGYDO-WVB17180`, every `AI_*` function failed with `399258: not available for trial accounts`. The legacy `SNOWFLAKE.CORTEX.*` functions are blocked for new accounts (`399270`).
2. **Switched to a new Snowflake account:**
   - Account `NCFIAUQ-EF04574` (locator `AS71350`, region `AWS_AP_NORTHEAST_1` Tokyo), user `kandukuri3`, role `ACCOUNTADMIN`, warehouse `COMPUTE_WH`.
   - The user attached the same key pair; the fingerprint matches `SHA256:5MwgJ9Y3…EvUQ=`.
   - `.env` updated with the new account, host, user and password. Key-pair and password login both tested OK.
3. **Rebuilt the pipeline in the new account:**
   - `sf-setup`: RAW + CORE.
   - `sf-load --all`: 6 files, **2,171 rows**, 6 runs.
   - `sf-check`: 13 passed, 1 warning.
4. **Turned off the connector's cloud-platform detection** (`SNOWFLAKE_DISABLE_PLATFORM_DETECTION=true`, set in `snowflake_conn.connect()`). This removes the IMDS timeout warnings and the AWS STS call that used the local `~/.aws` profile.
5. **Probed Cortex on the new account:**
   - `AI_SENTIMENT` (with aspects), `AI_CLASSIFY` (multi-label), `AI_FILTER` + `PROMPT()`, `AI_COMPLETE` (with JSON-schema `response_format`) and `AI_AGG` all work.
   - Topic and aspect lists can come from a table column, so they can differ per client.
   - NULL input returns NULL, so rows that don't need scoring cost nothing.
   - Models available: `claude-sonnet-4-5`, `claude-haiku-4-5`, `llama3.3-70b`, `llama3.1-8b`. Not available: `mistral-large2`, `openai-gpt-4.1`, `snowflake-llama-3.3-70b`, `claude-3-5-sonnet`.
6. **`sql/03_enriched.sql`**, schema `ENRICHED`:
   - `TAXONOMY`: per-client topic, aspect and context labels, plus a `*` default. Seeded for `dishtv`; seeds never overwrite your edits. `CLIENT_TAXONOMY` resolves each client to its own labels or the default.
   - **AI output tables**, keyed on the exact version that was scored:
     - `REVIEW_AI`: `AI_SENTIMENT` with 6 aspects, `AI_CLASSIFY` topics.
     - `NEWS_AI`: `AI_FILTER` relevance, topics, sentiment.
     - `WEB_PAGE_AI`: `AI_COMPLETE` with claude-haiku-4-5 extracting plans, offers and key messages as JSON, plus a change summary against the previous version.
     - `WEEKLY_SUMMARY`: `AI_AGG` per competitor per week, for reviews and news separately.
     - `REFRESH_LOG`: rows processed per step per refresh.
   - **`ENRICHED.REFRESH(MAX_ROWS=2000, SUMMARY_WEEKS=8, MIN_REVIEWS=3, MIN_NEWS=1)`** does the incremental scoring:
     - Scores only unscored rows, newest first, capped per step.
     - Regenerates a weekly summary only when that week's item count changes.
     - Deletes news summaries whose articles all turned out to be irrelevant.
     - Summaries answer "Nothing notable" instead of producing filler.
   - **Consumer views:**
     - `ENRICHED.REVIEWS`: sentiment, score from -1 to 1, per-aspect sentiment, topics.
     - `REVIEW_TOPICS` and `REVIEW_ASPECTS`: long format, for charts.
     - `NEWS`: relevance, topics, sentiment.
     - `WEB_PAGES`: plans, offers, messages, change summary.
     - `PRICE_POINTS`: pricing history.
7. **CLI `ci-scraper sf-enrich [--max-rows] [--weeks]`** calls `REFRESH`. `run_scrape.ps1` now runs scrape → load → **enrich** → check; use `-NoEnrich` to skip enrichment.
8. **Enrichment run:**
   - Trial batch of 20 rows: inspected the output, then fixed the junk summaries for tiny weeks.
   - Full run in 91 seconds: **1,703 reviews, 309 news articles, 34 weekly review summaries, 26 weekly news summaries**.
   - Re-run scored **0** rows, so nothing is scored or billed twice.
9. **4 new checks:**
   - `enriched_coverage` (warn)
   - `enriched_ai_unique` (error: no double scoring)
   - `enriched_labels_valid` (error: labels are known and topics are in the taxonomy)
   - `enriched_summaries_present` (warn)
   - Result: **18 checks, 17 passed, 1 warning** (Sun Direct JS page).
10. **Tests:** added an `sf-enrich` CLI test. **25 passed.**

### First insights (Google Play reviews, 2026-11-20)
| Competitor | Avg rating | Avg sentiment (-1..1) | % negative | Top complaint topics |
|---|---|---|---|---|
| Sun Direct | 1.67 | -0.64 | 80% | app experience, billing & recharge, customer service |
| Watcho | 2.02 | -0.51 | 70% | app experience, signal & technical |
| Airtel DTH | 2.22 | -0.42 | 60% | customer service, signal & technical, billing |
| JioTV | 2.29 | -0.41 | 57% | app experience, channels & content |
| Tata Play | 2.46 | -0.30 | 56% | app experience, channels & content |
| Dish TV | 2.55 | -0.30 | 59% | app experience, customer service |

- Most negative aspects across all reviews: signal and technical (-0.91), billing and recharge (-0.89), customer service (-0.88).
- News relevance filter: it removed 24% of "market" articles (mostly box-office and film news) and 36% of Airtel articles (telecom, not DTH).
- Example weekly news: "Harit Nagpal retires as Tata Play MD and CEO after 16 years", "Airtel launches Rs 1449 family plan", "Sony Vizha now on all four pay-DTH operators".

### Pending
- [ ] **Price extraction has nothing to read.** Competitor homepages state no prices, so `PRICE_POINTS` is empty. Add pricing, pack or recharge pages as `web_page` sources in `configs/clients/dishtv.yaml`.
- [ ] Sun Direct page is JS-rendered (carried over).
- [ ] Check the Cortex cost after it shows up in usage (usage data lags a few hours):
  `SELECT function_name, model_name, SUM(token_credits) FROM SNOWFLAKE.ACCOUNT_USAGE.CORTEX_FUNCTIONS_USAGE_HISTORY WHERE start_time > '2026-11-20' GROUP BY ALL;`
  Partial metering so far: AI_FUNCTIONS 0.0002 credits, warehouse 0.004 credits.
- [ ] Phase 4: dashboard (Streamlit in Snowflake), chat (Cortex Search over reviews and news, plus Cortex Analyst), alerts and weekly digest.
- [ ] Register the scheduled tasks (`automation/register_tasks.ps1`).
- [ ] Old account `EUJGYDO-WVB17180` still holds the earlier data and still has the key attached. Decide whether to keep it or drop it.
- [ ] Carried over: change the passwords (both were printed in session output), drop `SNOWFLAKE_PASSWORD` from `.env`, create a pipeline user and role with fewer permissions than `ACCOUNTADMIN`, add the GitHub Actions secret.

### Notes
- **Taxonomy changes are not retroactive.** Editing `ENRICHED.TAXONOMY` only affects newly scored rows. To re-score, `DELETE FROM ENRICHED.REVIEW_AI` (or `NEWS_AI`) and run `sf-enrich`.
- **AI_SENTIMENT tends to over-assign aspects.** Example: "very bad service" also gets negative for app and billing. Use aspect results for trends, not for judging single reviews.
- **Exploration queries:**
  ```sql
  USE DATABASE COMPETITIVE_INTEL;
  SELECT competitor, topic, COUNT(*), AVG(sentiment_score) FROM ENRICHED.REVIEW_TOPICS GROUP BY ALL ORDER BY 1, 3 DESC;
  SELECT competitor, aspect, COUNT(*), AVG(aspect_score) FROM ENRICHED.REVIEW_ASPECTS GROUP BY ALL ORDER BY 1, 4;
  SELECT * FROM ENRICHED.WEEKLY_SUMMARY ORDER BY week_start DESC, subject, competitor;
  SELECT competitor, title, topics, sentiment FROM ENRICHED.NEWS WHERE is_relevant ORDER BY published_at DESC;
  SELECT * FROM ENRICHED.REFRESH_LOG ORDER BY logged_at DESC;
  ```
