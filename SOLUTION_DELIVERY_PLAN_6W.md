# 6-Week Plan: Develop & Demo AI-Powered Business Competitive Intelligence (Snowflake)

**Use Case:** Leverage publicly available competitor data, pricing, customer reviews, and market trends to analyze competitive positioning, identify market opportunities, and generate AI-driven strategic recommendations.

**Objective:** Develop the company's **generalized, keyword-driven automated solution** over 6 weeks and deliver a **live end-to-end demo to company leadership**—proving how it deploys cleanly into **any single client's own Snowflake account**.

---

## 1. Core Architecture & Pitch Story

1. **Keyword-Driven Automated Fetching (`ci-scraper` + YAML):**
   - One generalized codebase; each client is configured via a single YAML (`keywords`, competitors, app IDs, pricing URLs).
   - `auto_sources` automatically collects news, app reviews, search trends, and pricing/web page diffs on a schedule.
2. **Everything Inside One Client Snowflake Account:**
   - **Data & AI:** `RAW` -> `CORE` -> `ENRICHED` (Cortex AI) -> `MART` (Positioning, Opportunities, Strategic Recommendations).
   - **Presentation:** **Streamlit in Snowflake (`APP.CI_DASHBOARD`)** + automated alerts & weekly executive digest.
3. **Deployment Model Per Client:**
   - Deployed on a lightweight **client VM / container / runner** (or Snowflake SPCS) pushing directly into **that client's Snowflake account**—no shared multi-client data hosting.

---

## 2. Simple 6-Week Team Plan (Build -> Company Demo)

| Week | Focus | What the Team Builds | Weekly Milestone |
|---|---|---|---|
| **1** | **Keyword Config & Core Setup** | - Generalized YAML schema (`keywords`, `competitors`, `apps`, `own_brands`) + `auto_sources`<br>- Reusable `ci-scraper` core (HTTP client, rate limits, watermarks, `content_hash`)<br>- Snowflake bootstrap (`sf-setup`, RSA key-pair auth, Cortex region check) | Define demo client keywords in YAML -> validates & fetches locally; Snowflake ready |
| **2** | **Automated Fetching (`RAW`)** | - Keyword-driven connectors: **News/RSS/GDELT**, **Google Play & App Store**, **Google Trends**, **Pricing/Web Pages**<br>- Snowflake `RAW` layer (`RECORDS`, `RUNS`, `COMPETITORS`) + `SnowflakeSink` (`PUT` + `COPY INTO`) | Live backfill + daily run lands all 4 signal types into Snowflake `RAW` |
| **3** | **Clean Data & Diffs (`CORE`)** | - Typed, deduplicated `CORE` views (`REVIEWS`, `NEWS`, `APP_STATS`, `WEB_PAGES`, `TRENDS`)<br>- `CHANGE_LOG` (tracks pricing/page diffs via `content_hash`)<br>- Automated data quality checks (`sf-check`) + `pytest` suite | Clean, trusted tables with automatic change detection & health checks |
| **4** | **Cortex AI & Strategy (`ENRICHED` + `MART`)** | - **Cortex AI (`ENRICHED`):** Sentiment & complaint topics, structured `PRICE_POINTS` extraction, weekly summaries<br>- **Positioning & Strategy (`MART`):** Share of Voice, Share of Search, CX & Price Index, 4-week deltas, AI Market Brief, SWOT, market opportunities & strategic recommendations (`INPUTS_HASH` incremental guard) | AI transforms raw signals into validated positioning, opportunities & recommendations |
| **5** | **Presentation Layer (Streamlit + Outputs)** | - **Streamlit in Snowflake (`APP.CI_DASHBOARD`):**<br>  1. *Market:* AI brief, strategic recommendations, positioning map, scorecard, SWOT<br>  2. *Customer Voice:* Sentiment trends & complaint heatmaps<br>  3. *Pricing:* Monthly pack price comparison & value flags<br>  4. *News & Changes / Data Health:* Competitor moves & pipeline status<br>- **Automated outputs:** Change alerts + Weekly Executive Digest (+ optional Cortex Q&A) | Interactive Snowsight dashboard + working alert & weekly digest |
| **6** | **Packaging, Rehearsal & Company Demo** | - Package deployment kit (VM/Docker script + `sf-setup` + `sf-deploy-app` + scheduler + cost monitor + viewer role)<br>- Verify portability by testing a **2nd YAML keyword config**<br>- Prepare demo dataset, pitch slides & live demo rehearsal<br>- **Deliver Live Demo to Company Leadership** | **Company Demo Day:** End-to-end live walkthrough approved for client rollout |

---

## 3. Simple Team Split

- **Data Engineer:** Generalized keyword-driven scraper, connectors, `RAW` loading, VM/Docker packaging & scheduler.
- **Snowflake & AI Engineer:** `CORE` SQL, Cortex AI (`ENRICHED`), positioning & strategy `MART`, Alerts/Digest/Cortex Q&A.
- **UI / BI & QA Engineer:** Streamlit in Snowflake (`APP.CI_DASHBOARD`), `sf-check` quality suite, tests, demo polish.
- **Tech Lead / Architect:** Deployment automation (`sf-setup` / `sf-deploy-app`), Snowflake security/cost controls, AI validation, demo narrative & pitch deck.

---

## 4. How the Competitive Analysis Works (The 4 Decision Pillars)

| Pillar | What It Evaluates | Business Decision It Enables |
|---|---|---|
| **1. Market** *(AI Brief, Strategic Recommendations, Positioning Map, Scorecard, SWOT)* | **Where everyone stands** — market attention (Share of Search + Share of Voice) vs. Customer Experience (CX Index), 4-week deltas, strengths & weaknesses | Identify which rival is gaining momentum, spot high-demand / low-CX competitors to target, and act on AI-generated strategy |
| **2. Customer Voice** *(Sentiment Trends & Complaint Heatmaps)* | **Why customers stay or churn** — aspect-level sentiment and complaint themes (pricing, app faults, support, billing) across competitors | Arm marketing with rival pain points and help product teams prioritize fixes before issues hurt retention |
| **3. Pricing** *(Monthly Pack Price Comparison & Value Flags)* | **How offers & pricing stack up** — Cortex-extracted plans normalized to monthly pricing (`base`, `add_on`, `bundle`) plus mispricing/value flags | Benchmark competitiveness apples-to-apples without manual spreadsheets and spot unusual pricing tiers immediately |
| **4. News & Changes / Data Health** *(Competitor Moves & Pipeline Status)* | **What changed recently & data trust** — launches, leadership/regulatory news, silent website/pricing edits (`CHANGE_LOG`), plus automated freshness & quality checks | React to competitor moves in days instead of quarters while giving leadership verified proof that every metric is fresh |

---

## 5. Company Demo Day Flow (15–20 Min Live Walkthrough)

1. **The Pitch (2 min):** Problem of manual competitor tracking -> our single generalized Snowflake solution deployed per client.
2. **Keyword-In Automation (3 min):** Show a single client YAML (`keywords` + competitors) -> trigger `ci-scraper run` and show records landing into Snowflake `RAW.RECORDS`.
3. **AI & Positioning Engine (3 min):** Show `CORE.CHANGE_LOG` + `ENRICHED.PRICE_POINTS` + `MART` AI brief/SWOT/recommendations running inside Snowflake Cortex.
4. **Live Streamlit Dashboard Walkthrough (6 min):** Walk leadership through `APP.CI_DASHBOARD` (*Market positioning map & strategic recommendations -> Customer Voice complaints -> Pricing comparison -> News & Data Health*).
5. **Proactive Outputs & Portability (3 min):** Show an automated pricing/sentiment alert + Weekly Executive Digest, and explain how swapping the YAML deploys the exact same solution into any new client's VM + Snowflake account.
