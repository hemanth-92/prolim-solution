# 2026-11-20 — Snowflake raw landing layer (scraper → Snowflake)

**Goal:** Get scraped data into Snowflake: create the database, `RAW` schema and tables, write a Snowflake sink that uses key-pair auth, and load the existing DishTV output. This closes the main gap in Phase 1 (Foundation).

### Done
1. **Snowflake objects** created by `ci-scraper sf-setup`, which runs `sql/01_raw.sql` and can be re-run safely:
   - Database `COMPETITIVE_INTEL`, schema `RAW`.
   - `RAW.JSONL_FORMAT`: file format, one JSON object per line.
   - `RAW.LANDING`: internal stage. Files are staged at `records/<client_id>/<run_id>[__<source_id>].jsonl.gz`.
   - `RAW.RECORDS`: one row per scraped record, with the source-specific fields in a `PAYLOAD` VARIANT column. Clustered by client and scrape date.
   - `RAW.RUNS`: one row per scraper run, with the full summary in a VARIANT column.
2. **Code**:
   - `src/ci_scraper/snowflake_conn.py`: connects using the `SNOWFLAKE_*` env vars. It uses key-pair auth when `SNOWFLAKE_PRIVATE_KEY_PATH` is set and falls back to the password otherwise.
   - `src/ci_scraper/sinks/snowflake.py`: `SnowflakeSink` PUTs a JSONL file to the stage, then runs COPY INTO `RAW.RECORDS`. Run summaries are MERGEd into `RAW.RUNS`. `backfill_client_dir()` loads the existing `data/out` files and skips runs already in Snowflake.
   - CLI: `run --snowflake` (live load), `sf-setup`, `sf-load --client X | --all`. The connector's INFO logs are silenced, because they print local cloud credential IDs.
   - `automation/run_scrape.ps1`: scrape to local JSONL, then `sf-load`. A Snowflake outage never blocks scraping, and the next run catches up. Use `-LocalOnly` to skip the Snowflake load.
3. **`.env`**: added `SNOWFLAKE_WAREHOUSE=COMPUTE_WH`, `SNOWFLAKE_DATABASE=COMPETITIVE_INTEL`, `SNOWFLAKE_SCHEMA=RAW`.
4. **Data loaded**:
   - Backfill of the 2026-11-11 output: 4 files, 1,539 rows, which matches the local line count exactly.
   - Live smoke test (`run --snowflake --limit 3`): 3 rows.
   - Full daily run via `run_scrape.ps1`: 629 records scraped and loaded, 0 failed sources, exit code 0.
   - **Total: 2,171 rows in `RAW.RECORDS`, 6 runs in `RAW.RUNS`.**
   - Record types: reviews, news, app_stats and web_page, for Tata Play, Airtel, Sun Direct, DD Free Dish, JioTV, plus Dish TV and Watcho from the earlier runs.
5. **Idempotency checked**: re-running `sf-load` loads 0 new rows. Runs already loaded live are skipped, so there are no duplicates.
6. **Tests**: added `tests/test_snowflake_sink.py` (7 offline tests with a fake connection). The full suite passes, **18 passed**.
7. Updated the "Current state of the build" table in `CI_SOLUTION_PLAN.md`, which was out of date.

### Pending
- [ ] Register the scheduled tasks: `.\automation\register_tasks.ps1` (daily 07:00, weekly Monday 07:30). Not run yet.
- [ ] Phase 2: typed views or dynamic tables per record type (`REVIEWS`, `NEWS`, `APP_STATS`, `WEB_PAGES`), de-duplication on `(client_id, source_id, record_key, content_hash)`, and change history.
- [ ] Carried over from the key-pair session: change the password, remove `SNOWFLAKE_PASSWORD` from `.env`, create a separate pipeline user and role instead of `ACCOUNTADMIN`, and add the GitHub Actions secret.
- [ ] Optional: `pip install -e .[snowflake]` so the package is installed properly. Today the connector was pip-installed into `.venv` directly.

### Notes
- **AWS credentials:** the Snowflake connector (v5.2.0) found an AWS credentials profile on this machine (`~/.aws`), logged its access key ID at INFO level, and made a call to AWS STS while logging in. This looks like the connector's automatic platform detection. The CLI now silences those logs. Check whether that AWS profile is still needed. If the call is unwanted, look at the connector's platform-detection settings.
- `RAW.RECORDS` is append-only. The same review can appear in several runs, so de-duplication happens downstream, as the plan says.
- Pass `-v` for progress logs. Without it, only warnings and errors are shown.
- Quick checks in Snowsight:
  ```sql
  USE DATABASE COMPETITIVE_INTEL;
  SELECT record_type, competitor, COUNT(*) FROM RAW.RECORDS GROUP BY ALL ORDER BY 1, 3 DESC;
  SELECT run_id, total_records, failed_sources FROM RAW.RUNS ORDER BY run_id DESC;
  ```
