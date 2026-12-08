# 2026-11-20 — Generalized market analysis layer

**Goal:** Most of the data was app reviews, which only show customer complaints. Build a market analysis that works for any client or industry: demand, attention, experience, price and activity, plus AI conclusions. The agreed order was: (1) market metrics, the Market tab and the AI brief/SWOT; (2) Google Trends; (3) regulator and industry sources. All three are done.

### Done
1. **Search demand: Google Trends connector**, `src/ci_scraper/connectors/google_trends.py`, type `google_trends`.
   - Uses `pytrends` (optional extra `trends`). It's unofficial, but robots.txt allows the `/trends/api/` endpoints it calls.
   - `pytrends` retries are turned off, because its retry code passes an argument that urllib3 2.x removed.
   - All competitors go into one comparison, so values share one scale. For more than 5 terms, every batch repeats an anchor term and later batches are rescaled to batch 1 (`plan_batches`, `combine_batches`).
   - Emits one `trend` record per competitor per day, attributed to that competitor through a new `competitor=` override in `Connector.record()`.
   - Config:
     - `auto_sources.search_trends: true`, plus `trends_geo`, `trends_timeframe` (default `today 3-m`) and `trends_frequency` (default weekly).
     - `Competitor.search_term` sets the term per competitor, e.g. "Airtel DTH" instead of "Airtel Digital TV".
   - Probe result (3 months, India): Tata Play 43.6, Airtel DTH 18.1, Sun Direct 17.9, JioTV 11.8, DD Free Dish 8.3.
   - `CORE.TRENDS` view: daily interest per competitor; the latest fetch wins, because Google re-estimates recent days.
2. **Price extraction: added `plan_type`** (base | add_on | bundle | other) to the Cortex schema and `ENRICHED.PRICE_POINTS`, so price comparisons are like-for-like. Re-scored the 7 pages.
3. **`sql/05_mart.sql`, schema `MART`:**
   - `COMPETITOR_WEEKLY`: additive measures per competitor per week, plus share of voice, share of search, CX index, price index and install growth.
   - `COMPETITOR_POSITION`: last 4 weeks against the prior 4, with ratios recomputed from sums.
   - `COMPETITOR_CONTEXT` and `MARKET_CONTEXT`: the JSON the model reads. Includes metrics, top complaint topics, aspect sentiment, recent changes, weekly AI summaries, market news and regulator page changes.
   - `MARKET_BRIEF` and `COMPETITOR_SWOT` tables, filled by `MART.REFRESH_INSIGHTS()` using claude-sonnet-4-5 (the SWOT uses JSON-schema output). Each context is hashed (`INPUTS_HASH`), so text only regenerates when its inputs change. Views `LATEST_BRIEF` and `LATEST_SWOT`.
   - `ci-scraper sf-enrich` now calls `REFRESH_INSIGHTS` after `ENRICHED.REFRESH`; `--no-insights` skips it.
4. **Fixes found by reading the AI output:**
   - "Week-over-week" wording: data keys renamed to `*_prior_4_weeks`, and the prompt states the periods.
   - "Install growth 10.2%" was really 0.102%: the prompt now states that `_pct` fields are already percentages, and keys are clearer.
   - Small samples: the prompt says to flag shares based on fewer than 5 articles. The brief now writes "based on only 1 article, a small sample".
   - Unstable hash: ties in `ARRAY_AGG` order made the brief regenerate on every run. Added deterministic tie-breakers, and the period label changes weekly, not daily. Verified 5 identical hashes and a 0/0 regeneration on re-run.
5. **Config `client.own_brands`:** the client's own brands (Dish TV, Watcho) are named and flagged in `RAW.COMPETITORS` (group `client`, `is_client`), but never scraped.
6. **Dashboard: new first tab "Market".**
   - Leader tiles: most talked about, most searched, best CX, most active.
   - The AI market brief.
   - A positioning map: CX index against share of search, bubble size = share of voice, dashed market-average lines.
   - A scoreboard with Δ against the prior 4 weeks.
   - Weekly share of search as lines.
   - Weekly share of voice as stacked article-count bars. A share line swung 0↔100% on 1–2 articles; bars show volume and share together.
   - SWOT cards per competitor and a metric-definitions expander.
   - Rendered every chart to PNG and inspected it. Fixed: share-of-voice form, legends listing undrawn competitors, and week labels one day off (Vega weeks start on Sunday).
7. **Regulator / industry (TRAI) sources:**
   - `trai_rss_broadcasting` (rss_feed). The RSS connector now matches keywords as whole words ("TV" no longer matches inside "Society") and supports `exclude_keywords`, which drops TRAI consumer-workshop listings.
   - `web_trai_press_releases` (daily) and `web_trai_performance_reports` (weekly).
   - Their page changes feed the brief through `regulator_and_industry_page_changes`.
8. **Checks** (now 21; 20 passed, 1 warning for Sun Direct's JS page):
   - `mart_shares_sum_to_one` (error)
   - `mart_insights_current` (warn: brief under 8 days old, SWOTs parse)
   - `core_trends_valid` (warn)
   - `raw_record_type_known` now includes `trend`.
9. **Tests: 41 passed.**
   - Trends batches, anchor rescaling, connector records.
   - Position deltas and market leader.
   - Whole-word and exclude RSS filtering.

### Findings (last 4 weeks)
| Competitor | Share of voice | Share of search | CX index |
|---|---|---|---|
| Tata Play | 57% | 44% | 36 |
| Airtel DTH | 2% (1 article) | 19% | 24 |
| Sun Direct | 5% | 19% | 19 |
| JioTV | 7% | 11% | 31 |
| DD Free Dish | 24% | 8% | – (no reviews) |
| Dish TV (client) | 5% | – (not in Trends) | 40 |

- Sun Direct draws a lot of search (19%) but little news (5%), and has the worst CX of the paid DTH operators.
- Tata Play leads attention and is the best-rated rival. Watch its leadership change: Harit Nagpal retired as MD and CEO.

### Pending
- [ ] **Price index is indicative only.** Tata Play's main DTH base packs aren't on the scraped pages, which only have OTT combos and broadcaster add-ons. Find a Tata Play base-pack page; Sun Direct pricing still needs a browser fetch.
- [ ] **Dish TV isn't in the Trends comparison** (own brand, not a competitor). Optionally add own brands to `trends_search` terms as a benchmark.
- [ ] TRAI RSS has no broadcasting items today. Re-check in a week that the keyword filter catches real releases.
- [ ] Phase 4 continued: chat (Cortex Agent: Analyst + Search), email digest using `MART.LATEST_BRIEF`, alerts.
- [ ] Carried over: register scheduled tasks, share the app with a viewer role, change passwords.

### Notes
- Cost: `REFRESH_INSIGHTS` makes about 1 + N(competitors) claude-sonnet-4-5 calls only when inputs change. Daily that's typically 1 brief + a few SWOTs.
- Exploration:
  ```sql
  SELECT * FROM COMPETITIVE_INTEL.MART.COMPETITOR_POSITION ORDER BY period, share_of_search DESC;
  SELECT brief FROM COMPETITIVE_INTEL.MART.LATEST_BRIEF;
  SELECT competitor_name, swot:headline::string FROM COMPETITIVE_INTEL.MART.LATEST_SWOT;
  ```
