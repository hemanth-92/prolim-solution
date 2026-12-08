# 2026-11-20 — Phase 4: Streamlit in Snowflake dashboard

**Goal:** Show the data. We discussed plain HTML files in Snowflake first. Snowflake can store and generate HTML, but its stage links serve files as `application/octet-stream`, so browsers download them instead of opening them (tested). The user chose a **Streamlit in Snowflake app**.

**App URL:** https://app.snowflake.com/ncfiauq/ef04574/#/streamlit-apps/COMPETITIVE_INTEL.APP.CI_DASHBOARD
**Object:** `COMPETITIVE_INTEL.APP.CI_DASHBOARD`. **Warehouse runtime** (`SYSTEM$WAREHOUSE_RUNTIME`), warehouse `COMPUTE_WH`, packages pinned with `environment.yml`: streamlit 1.52.2, altair 6.3.0, pandas 2.3.3. (See fix 10 below.)

### Done
1. **HTML-in-Snowflake test:** uploaded a test HTML file to a stage (with server-side encryption) and fetched it via `GET_PRESIGNED_URL`. The content came back intact, but as a download. Dropped the test `REPORTS` schema afterwards.
2. **Supporting tables** in `sql/01_raw.sql`:
   - `RAW.COMPETITORS`: name, group, client flag and config order (drives fixed chart colours). `sf-load` syncs it from the YAML config through `sync_competitors()`, including a "Market (industry)" row.
   - `RAW.QUALITY_RESULTS`: `sf-check` now stores every batch (`quality.persist_results()`), so the dashboard can show check status.
3. **App code** in `apps/ci_dashboard/`:
   - `streamlit_app.py`: the UI. It uses the viewer's Snowflake session inside Snowflake, and falls back to the `.env` key pair locally.
   - `ci_logic.py`: pure helpers (colours, competitor order, plan-name parsing, value flags), unit-tested.
   - **Filters** in one row: client, period (4/8/12/26 weeks or all time), competitors, store.
   - **Overview:** KPI tiles, a per-competitor scorecard (rating, sentiment, % negative, top complaint topic, reply rate, Play rating, app version, news, changes), and this week's AI summaries.
   - **Customer voice:** weekly sentiment line chart (hover crosshair and tooltip), a topic × competitor heatmap (share of reviews), an aspect × competitor heatmap (diverging sentiment), and a review explorer (topic, sentiment, rating and text filters).
   - **Pricing:** price-per-month strip plot (log scale; ₹0 free-to-air packs listed, not plotted), "longer plans that cost more per month" flags, and a filterable table of all plans with source links.
   - **News & changes:** the change log, the news table (relevant-only toggle, topic and headline filters, links), and the weekly news digest by week.
   - **Data health:** check results (icon + label), freshness per source, recent runs, AI coverage and refresh log.
4. **Chart design** follows the dataviz skill's validated reference palette:
   - 8 fixed categorical slots in config order; colour follows the competitor, and market or a 9th+ competitor gets muted grey.
   - Blue ↔ red diverging scale with a grey midpoint for sentiment, interpolated in `lab`.
   - Blue sequential scale for shares.
   - Tooltips on every chart, a "View as table" under each, and dark-mode colour steps through `st.context.theme`.
5. **Verification:**
   - Streamlit `AppTest`, headless against live Snowflake, with the local install pinned to Snowflake's versions (streamlit 1.52.2, altair 6.3.0, pandas 2.3.3). No exceptions across period, store and competitor filter changes.
   - Rendered all 4 charts to PNG with `vl-convert` and inspected them. Found and fixed:
     - The price chart was empty because 5 free-to-air packs at ₹0 break a log scale.
     - The diverging colours drifted to orange/purple; fixed with `interpolate="lab"`.
6. **Deploy:** `sql/04_app.sql` creates schema `APP` and stage `APP.STREAMLIT_SRC`. `ci-scraper sf-deploy-app` uploads the app files and runs `CREATE OR REPLACE STREAMLIT`. Verified with `DESCRIBE STREAMLIT` and `LIST` of the version files.
7. *(Superseded by fix 10.)* First deploy: the app defaulted to the container runtime, and I wrongly assumed it shipped a recent Streamlit, so I removed `environment.yml`. The session comes from `get_active_session()`, falling back to `st.connection("snowflake")`.
8. `pyproject.toml` has a new `dashboard` extra for local dev, pinned to the Snowflake versions.
9. Tests: added `tests/test_dashboard_logic.py` (6 tests, 10 cases); the first run caught a plan-name bug ("Value Pack" was becoming "Value"). **35 passed.**

10. **Fix: the app failed in Snowflake** with `AttributeError: module 'streamlit' has no attribute 'column_config'`. The deployed app ran an old Streamlit; `column_config` needs ≥ 1.23.
    - **Cause:** with no version pin, Snowflake resolved the default package `streamlit` to an old version. Snowflake docs ([runtime environments](https://docs.snowflake.com/developer-guide/streamlit/app-development/runtime-environments), [dependency management](https://docs.snowflake.com/en/developer-guide/streamlit/app-development/dependency-management)) say a container runtime can pin versions only through a PyPI artifact repository (`snowflake.snowpark.pypi_shared_repository` plus a grant of `SNOWFLAKE.PYPI_REPOSITORY_USER`). The warehouse runtime pins with `environment.yml` from the Snowflake Anaconda channel (supports Streamlit 1.22.0–1.52.2).
    - **Fix:**
      - `sf-deploy-app` now creates the app with `RUNTIME_NAME = 'SYSTEM$WAREHOUSE_RUNTIME'` and uploads `environment.yml` pinning python 3.11, streamlit 1.52.2, altair 6.3.0, pandas 2.3.3 and snowpark.
      - Verified with `DESCRIBE STREAMLIT`: `user_packages = python==3.11,streamlit==1.52.2,altair==6.3.0,pandas==2.3.3,...`
    - **Guards added:** the app stops with a clear message if Streamlit < 1.50, and the footer shows the running Streamlit, pandas and altair versions.
    - **Trade-off:** the warehouse runtime gives each viewer their own instance on `COMPUTE_WH`, and the warehouse runs while the app is open (auto-suspends after). The container runtime would need the artifact-repository setup.
11. **Second fix:** opening the app then failed with `Cannot create a Python function with the specified packages ... Packages not found: python==3.11`.
    - **Cause:** `python=3.11` is not a package in the Snowflake channel. The runtime already provides Python 3.11.
    - **Fix:** removed that line from `environment.yml`.
    - **Verified:** before redeploying, created a temporary Python UDF with the same `PACKAGES` list. It resolved and imported streamlit 1.52.2, altair 6.3.0 and pandas 2.3.3. `DESCRIBE STREAMLIT` now shows `user_packages = streamlit==1.52.2,altair==6.3.0,pandas==2.3.3,snowflake-snowpark-python`.

### Pending
- [ ] **Open the app in Snowsight and confirm it renders.** It could only be tested locally and headless. The Snowflake-side run (container runtime session) still needs a look.
- [ ] Display names: the client's own historical brands show as "Dishtv" and "Watcho", because they aren't in the config. Optionally add display names to the config.
- [ ] Phase 4 continued: chat (Cortex Agent combining Cortex Analyst over `ENRICHED` and Cortex Search over review and news text), then the weekly email digest and alerts.
- [ ] Sharing: grant `USAGE` on the database, schemas and app plus `SELECT` on the views to a viewer role, so people other than `ACCOUNTADMIN` can open it.
- [ ] Cost: on the warehouse runtime, `COMPUTE_WH` runs while someone has the app open. Data is cached for 10 minutes per client. If many people use it, consider the container runtime with the artifact repository.

### Notes
- Run locally: `pip install -e .[dashboard]`, then `streamlit run apps/ci_dashboard/streamlit_app.py`
- Redeploy after changes: `ci-scraper sf-deploy-app`. Files: `streamlit_app.py`, `ci_logic.py`.
