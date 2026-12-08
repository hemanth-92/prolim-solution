# Sessions

Day-wise log of work on this project. There is one file per session, named `YYYY-MM-DD_short-topic.md` so you can see the date and the subject at a glance.

Each file has four sections: **Goal**, **Done**, **Pending**, and **Notes**. When a pending item from an earlier session gets finished, tick it in that session's file and record it in the new session's file.

Never write secrets (passwords, private key contents) into these files.

| Date | Session about | File |
|------|---------------|------|
| 2026-11-20 | Snowflake key-pair authentication: generated RSA key pair to attach to the `HEMANTH` user | [2026-11-20_snowflake-key-pair-auth.md](2026-11-20_snowflake-key-pair-auth.md) |
| 2026-11-20 | Snowflake raw landing layer: `COMPETITIVE_INTEL.RAW` tables, Snowflake sink, backfill + daily load (2,171 rows) | [2026-11-20_snowflake-raw-landing.md](2026-11-20_snowflake-raw-landing.md) |
| 2026-11-20 | Phase 2 core modelling: `CORE` typed views (reviews, news, app stats, web pages), version history, change log, 14 data-quality checks, Play UTC fix | [2026-11-20_phase2-core-modelling.md](2026-11-20_phase2-core-modelling.md) |
| 2026-11-20 | Phase 3 AI enrichment: moved to account `NCFIAUQ-EF04574` (trial blocked Cortex), reloaded data, `ENRICHED` schema: review/news sentiment + topics, page extraction, weekly summaries | [2026-11-20_phase3-ai-enrichment.md](2026-11-20_phase3-ai-enrichment.md) |
| 2026-11-20 | Competitor pricing: Tata Play + Airtel pack pages added, 134 normalised price points (`ENRICHED.PRICE_POINTS`) | [2026-11-20_competitor-pricing-pages.md](2026-11-20_competitor-pricing-pages.md) |
| 2026-11-20 | Phase 4 dashboard: Streamlit in Snowflake app `APP.CI_DASHBOARD` (overview, customer voice, pricing, news & changes, data health); HTML-in-stage tested and rejected | [2026-11-20_phase4-streamlit-dashboard.md](2026-11-20_phase4-streamlit-dashboard.md) |
| 2026-11-20 | Generalized market analysis: `MART` schema (share of voice/search, CX & price index, momentum), Google Trends connector, TRAI sources, AI market brief + SWOT, Market tab | [2026-11-20_market-analysis-layer.md](2026-11-20_market-analysis-layer.md) |
