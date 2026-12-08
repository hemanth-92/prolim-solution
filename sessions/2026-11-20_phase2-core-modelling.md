# 2026-11-20 — Phase 2: core modelling (typed views, de-duplication, change history, data quality)

**Goal:** Turn the append-only `RAW.RECORDS` table into clean, typed, de-duplicated tables per record type, track how records change over time, and add data-quality tests. Phase 2 of `CI_SOLUTION_PLAN.md`.

### Done
1. **Profiled the payloads** in `RAW.RECORDS` per record type and source type, to see the field names, types and how often each key repeats.
2. **Bug fix: Google Play timestamps.**
   - `google-play-scraper` returns naive *local* time (IST, +05:30 on this machine). Play review times were therefore 5.5 hours off from App Store times and from UTC.
   - `connectors/google_play.py` now writes UTC with an explicit offset.
   - The review watermark is compared as a datetime, and old naive state values are still read correctly.
   - Rows already in RAW are not touched. The SQL function `CORE.TO_UTC()` treats timestamps with no offset as +05:30.
3. **`sql/02_core.sql`**, schema `COMPETITIVE_INTEL.CORE`. These are views: always current, with no refresh jobs and no storage cost.
   - `CORE.TO_UTC(s)`: parses any timestamp the scraper writes into UTC. Tested on naive, fractional-second, `+00:00`, `-07:00`, `Z`, empty and garbage values.
   - `CORE.RECORD_VERSIONS`: one row per distinct version, i.e. per (client, source, record_key, content_hash). It has first/last seen, times seen, version number and an `IS_LATEST` flag. All the other views build on this.
   - `CORE.REVIEWS`: the latest state of each review, with rating, text, reply, `REPLY_HOURS` and version count. 1,759 reviews.
   - `CORE.NEWS`: one row per article per competitor, merged across the keyword searches that found it (`KEYWORDS`, `SOURCE_IDS` arrays). 329 articles.
   - `CORE.APP_STATS`: one daily snapshot per app, with rating, rating counts, 1–5 star histogram, installs and version. 10 snapshots.
   - `CORE.WEB_PAGES`: every version of every tracked page, with `VALID_FROM`/`VALID_TO`/`IS_CURRENT` (keeps full history). 3 pages.
   - `CORE.CHANGE_LOG`: dated change events. The event types are `web_page_changed`, `app_version_released`, `app_rating_changed` (displayed rating moved at 1 decimal), `review_reply_added`, `review_rating_changed` and `review_text_edited`. It already found 4 real events: Airtel released 4.154.6 → 4.155.2, a Tata Play reviewer changed their rating from 2 to 5, and two reviews were edited.
4. **Data-quality framework.**
   - `src/ci_scraper/quality.py` and the `ci-scraper sf-check` command.
   - Each file in `sql/checks/*.sql` returns the rows that break one rule and has a header `-- severity: error|warn` and `-- description:`.
   - There are 14 checks: uniqueness for every CORE view, valid ranges (ratings, timestamps, star histogram vs rating count), no rows lost during de-duplication (RAW ↔ RECORD_VERSIONS reconcile), freshness (36 hours), failed sources in the latest run, runs logged, known record types, web pages with real content, one current version per page.
   - Result: **13 passed, 1 warning, 0 failed.**
5. **`sf-setup`** now applies every `sql/[0-9]*.sql` file in order. `--only 02` applies a single file. Re-running it is safe; verified.
6. **`automation/run_scrape.ps1`** now runs scrape → Snowflake load → `sf-check`. An error-level check failure makes the exit code 1.
7. **Tests:** added `tests/test_quality_and_play_time.py` (6 tests). The full suite passes, **24 passed**.
8. Updated the "Current state of the build" table in `CI_SOLUTION_PLAN.md`.

### Pending
- [ ] **Sun Direct homepage is JS-rendered.** The scraper only captures 10 characters ("Sun direct"), so the `core_web_pages_have_content` check warns. Fix it with a browser-based fetch (the `browser` extra, Playwright) or by tracking a server-rendered page such as their packs or pricing page.
- [ ] Register the scheduled tasks: `.\automation\register_tasks.ps1`.
- [ ] Phase 3, AI enrichment with Cortex: sentiment and topics on `CORE.REVIEWS` and `CORE.NEWS`, extraction of prices and offers from `CORE.WEB_PAGES`, and summaries. The enriched outputs should be *materialized incrementally* (tables or dynamic tables) so the AI functions are not re-run on every query.
- [ ] Carried over: change the password, remove `SNOWFLAKE_PASSWORD` from `.env`, create a pipeline user and role with fewer permissions than `ACCOUNTADMIN`, and add the GitHub Actions secret.

### Notes
- **`REVIEWED_AT` is the time of the reviewer's latest edit,** not the original post time. Both stores report it that way. 23 Play reviews have `REPLIED_AT < REVIEWED_AT` because the user edited after the developer replied. That is expected, so the check for it was removed and the behaviour is documented in the view.
- **Newest Play reviews arrive about a day late.** The newest Play review is about 24 hours older than the scrape time. That is how the Play feed behaves, not a pipeline lag.
- **Some news is old.** Bing News returns some old articles; the earliest is from 2005. Filter on `PUBLISHED_AT` in marts and dashboards.
- **App snapshot history.** `APP_STATS` has 11-11 and 11-20 snapshots. Dish TV and Watcho (the client's own apps) appear only on 11-11, because the config now excludes the client's own brands.
- **Useful queries:**
  ```sql
  USE DATABASE COMPETITIVE_INTEL;
  SELECT * FROM CORE.CHANGE_LOG ORDER BY detected_at DESC;
  SELECT competitor, store, COUNT(*), AVG(rating), AVG(has_reply::int) reply_rate, MEDIAN(reply_hours)
  FROM CORE.REVIEWS GROUP BY ALL ORDER BY 4;
  SELECT competitor, snapshot_date, app_version, rating, ratings_count FROM CORE.APP_STATS ORDER BY 1, 2;
  ```
