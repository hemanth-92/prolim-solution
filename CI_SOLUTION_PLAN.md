# AI-Powered Business Competitive Intelligence on Snowflake

Outline, delivery plan, automation design and client pitch.

Figures in `[brackets]` are placeholders to fill in per client. Nothing in this document is a measured result yet.

---

## 1. The idea in one paragraph

Every business watches its competitors, but mostly by hand: someone reads reviews, checks pricing pages, skims news and pastes findings into a slide once a quarter. This solution replaces that with a pipeline. Public competitor data is collected automatically every day, landed in Snowflake, enriched by Snowflake Cortex AI (sentiment, topics, summaries, change detection), and served back as dashboards, alerts and a chat interface where a business user can ask "what changed with competitor X this week?" in plain English.

One engine serves many clients. Onboarding a new client is a configuration file, not a new project.

---

## 2. Solution outline

### 2.1 Layers

| # | Layer | What it does | Technology |
|---|---|---|---|
| 1 | Collect | Pulls public data per client and competitor on a schedule | Python `ci_scraper` (config-driven connectors) |
| 2 | Land | Stores every record in one raw table, payload as VARIANT | Snowflake `RAW` schema |
| 3 | Model | Cleans, deduplicates and types records per kind (reviews, news, pricing, pages) | Dynamic Tables or dbt |
| 4 | Enrich | Sentiment, topic classification, entity extraction, summaries, embeddings | Snowflake Cortex AI functions |
| 5 | Serve | Dashboards, natural-language Q&A, search over documents | Streamlit in Snowflake, Cortex Analyst, Cortex Search |
| 6 | Act | Alerts on significant changes, weekly digest to stakeholders | Snowflake Alerts and Tasks, email or Slack or Teams |

### 2.2 Data sources (all public)

| Signal | Example sources | Business question it answers |
|---|---|---|
| Customer voice | App store reviews, review sites | What do their customers complain about and praise? |
| Product and pricing | Competitor websites, plan and pricing pages | Did they change price, packaging or offers? |
| Market news | RSS feeds, news search, press releases | What did they announce? |
| Demand | Search trends | Whose brand interest is rising or falling? |
| Hiring | Public career pages | Where are they investing? |
| Regulatory | Regulator publications | What market rules are changing? |

Each source is a connector. New source types are added as plug-ins without touching the core.

### 2.3 Data model

- **`RAW.RECORDS`**: one table for everything. Columns: client, source, competitor, record type, record key, payload (VARIANT), URL, scraped time, run id, content hash.
- **Typed views or dynamic tables** per record type: `REVIEWS`, `NEWS`, `WEB_PAGES`, `APP_STATS`, `TRENDS`.
- **Change history**: the content hash detects when a page or price changed, so each change becomes a dated event.
- **Enriched tables**: the typed tables plus AI columns (sentiment score, topic, summary, entities, embedding).
- **Marts**: competitor scorecard, share of voice, sentiment trend, change log, weekly digest.
- **Multi-tenant**: every row carries `client_id`; row access policies keep each client's data separate.

### 2.4 Where the AI is used

| Capability | Cortex feature | Output |
|---|---|---|
| Sentiment on reviews and news | `AI_SENTIMENT` | Score per review, trend per competitor |
| Topic tagging (price, service, app quality, content, billing) | `AI_CLASSIFY` | Complaint and praise themes |
| Entity and fact extraction (plan names, prices, offers) | `AI_EXTRACT` / `AI_COMPLETE` with structured output | Structured pricing and offer table |
| Summaries across many rows | `AI_SUMMARIZE_AGG`, `AI_AGG` | "This week in 5 lines" per competitor |
| What changed between two page versions | `AI_COMPLETE` | Plain-language change description |
| Search across all collected text | Cortex Search | Retrieval for the chat interface |
| Questions over the numbers | Cortex Analyst with a semantic model | Natural-language to SQL answers |
| Single chat front end | Snowflake Intelligence or a Cortex Agent | "Ask your competitive data" |

All AI runs inside Snowflake, so the data does not leave the client's account.

---

## 3. Automation

The goal is zero manual steps between "a competitor changed something" and "the right person knows".

### 3.1 End-to-end flow

```
Scheduler (GitHub Actions cron, or Snowflake Task + container)
   -> ci-scraper run --client <id> --frequency daily
        -> connectors fetch only new data (watermarks per source)
        -> records written to Snowflake RAW.RECORDS
   -> Dynamic Tables refresh typed and deduplicated tables
   -> Task runs Cortex enrichment on new rows only
   -> Marts refresh
   -> Alerts evaluate rules  -> notification (email / Slack / Teams)
   -> Weekly Task builds the digest -> sent to stakeholders
```

### 3.2 What is automated

| Step | Mechanism | Frequency |
|---|---|---|
| Collection | Scheduled workflow per client and frequency tag | Daily, weekly, monthly per source |
| Incremental loading | Watermark state per source, content hash for change detection | Every run |
| Transformation | Dynamic Tables with a target lag | Continuous |
| AI enrichment | Stream on new rows plus a Task, so each row is scored once | After each load |
| Alerts | Snowflake Alerts on rules such as price change, sentiment drop, review spike, new launch | Hourly or daily |
| Digest | Task that summarises the week per competitor and sends it | Weekly |
| Client onboarding | Add one YAML file, run a validation command, merge | On demand |
| Monitoring | Run log table, failed-source alert, credit usage monitor | Every run |

### 3.3 Example alert rules

- A competitor's pricing page changed.
- A competitor's average review sentiment dropped by more than `[x]` points week on week.
- Review volume for a competitor is more than `[x]` times its four-week average.
- A news item mentions a competitor together with launch, acquisition, outage or regulatory terms.

### 3.4 Cost and compliance controls

- AI functions run only on new or changed rows, never on the full history again.
- A dedicated warehouse with a resource monitor caps monthly credits.
- Only public data is collected; robots.txt is respected and requests are rate limited per host.
- No logins, no personal data harvesting; review author names are not needed and can be dropped at load.
- Each source's terms of use are reviewed during onboarding, and sources that disallow collection are replaced by an official API or a licensed feed.

---

## 4. Delivery plan

| Phase | Duration | Deliverables | Exit criterion |
|---|---|---|---|
| 0. Discovery | `[1 week]` | Competitor list, priority questions, source list, success metrics | Client signs off scope |
| 1. Foundation | `[2 weeks]` | Scraper core, 3 connectors (reviews, news, web page), Snowflake raw table, scheduled runs | Data lands daily without manual steps |
| 2. Modelling | `[2 weeks]` | Typed tables, deduplication, change history, data quality tests | Clean tables per record type |
| 3. AI enrichment | `[2 weeks]` | Sentiment, topics, extraction, summaries, embeddings | Enriched tables validated on a sample by the client |
| 4. Experience | `[2 weeks]` | Dashboard, chat over the data, alerts, weekly digest | Business users answer their priority questions themselves |
| 5. Harden and hand over | `[1 week]` | Monitoring, cost controls, access policies, runbook, onboarding guide | Runs unattended for two weeks |

A proof of concept covering phases 0 to 3 for one client and `[3-5]` competitors is a sensible first engagement.

### Current state of the build

| Component | Status |
|---|---|
| Client config schema, record envelope, HTTP client, connector registry, state store | Written |
| Connectors (Google Play, App Store, Bing News, RSS, GDELT, web page), runner, CLI | Written |
| Sinks: local JSON lines, Snowflake (PUT + COPY into `RAW.RECORDS`, run log in `RAW.RUNS`) | Written |
| Snowflake raw layer DDL (`sql/01_raw.sql`), key-pair auth | Written, deployed to `COMPETITIVE_INTEL.RAW` |
| Core layer (`sql/02_core.sql`): typed views `CORE.REVIEWS`, `NEWS`, `APP_STATS`, `WEB_PAGES`; version history `CORE.RECORD_VERSIONS`; `CORE.CHANGE_LOG` | Written, deployed |
| Data-quality checks (`sql/checks/`, `ci-scraper sf-check`) | Written, run after every scheduled load |
| AI enrichment (`sql/03_enriched.sql`, `ci-scraper sf-enrich`): review aspect sentiment + topics, news relevance/topics/sentiment, web page plan/offer extraction + change summaries, weekly summaries per competitor | Written, deployed, run after every scheduled load |
| Market analysis layer (`sql/05_mart.sql`): `MART.COMPETITOR_WEEKLY` / `COMPETITOR_POSITION` (share of voice, share of search, CX index, price index, install growth, moves), AI market brief + per-competitor SWOT (`MART.REFRESH_INSIGHTS`, run by `sf-enrich`) | Written, deployed |
| Search demand: `google_trends` connector (pytrends, anchor-rescaled batches) -> `CORE.TRENDS` | Written, weekly source |
| Regulator/industry sources: TRAI RSS (whole-word keyword + exclude filters), TRAI press-release and performance-report pages | Configured for dishtv |
| Alerts, weekly digest | Not built yet |
| Dashboard: Streamlit in Snowflake `COMPETITIVE_INTEL.APP.CI_DASHBOARD` (`apps/ci_dashboard/`, `ci-scraper sf-deploy-app`): Market (brief, positioning map, share of voice/search, SWOT), overview, customer voice, pricing, news & changes, data health | Written, deployed |
| Chat (Cortex Agent: Analyst + Search) | Not built yet |
| Tests | Offline suite (config, connectors, runner, Snowflake sink, checks, timestamps) |
| Scheduled runs | Windows Task Scheduler scripts in `automation/` (scrape, load to Snowflake, run checks); tasks not registered yet |

### Team

| Role | Responsibility |
|---|---|
| Data engineer | Scraper, Snowflake loading, orchestration |
| Analytics engineer | Models, marts, semantic model |
| AI engineer | Cortex prompts, evaluation, chat agent |
| Business analyst | Requirements, validation with the client, dashboard design |

### Risks

| Risk | Mitigation |
|---|---|
| A site blocks or changes its layout | Connector-level failure alerts, official APIs where available, plug-in design isolates the fix |
| Source terms of use | Review at onboarding, prefer APIs and licensed feeds |
| AI output quality | Human-reviewed sample per client, fixed label sets, track accuracy over time |
| Cortex cost growth | Incremental enrichment, resource monitors, smaller models for bulk tagging |
| Model or function availability by region | Confirm availability in the client's Snowflake region during discovery |

---

## 5. Client pitch

### 5.1 One-line pitch

Know what your competitors did this week, what their customers are saying about them, and what it means for you, without anyone on your team collecting it by hand.

### 5.2 The problem

- Competitive tracking is manual, occasional and depends on whoever has time.
- By the time a pricing change or a wave of complaints reaches a slide, the window to react has passed.
- The information exists in public, but it is scattered across stores, websites and news, and it is unstructured text nobody can query.

### 5.3 What we deliver

1. **An always-on feed** of competitor activity: reviews, pricing and product pages, news, demand trends.
2. **AI that reads it for you**: sentiment, complaint themes, extracted prices and offers, weekly summaries.
3. **A place to ask questions**: a dashboard and a chat interface over your own Snowflake data.
4. **Alerts that reach people**: a message when a competitor changes price or their ratings fall.

### 5.4 Why Snowflake

- The data, the AI and the dashboards all run in one platform you already govern.
- Your data stays in your account; AI functions run next to it.
- No separate AI infrastructure to buy or operate.
- Competitive data can be joined to your own sales, churn and campaign data, which is where the real value is.

### 5.5 Why us

- A reusable, configuration-driven engine: your setup is a config file, so onboarding takes days.
- Adding a competitor or a source later is a small change, not a new project.
- Built with compliance in mind: public data only, polite collection, documented sources.

### 5.6 Questions the client will be able to answer

- Which competitor's customers are most unhappy, and about what?
- Who changed their pricing or offers in the last 30 days?
- How does our app rating and sentiment compare with theirs over time?
- What did each competitor announce this month?
- Whose brand interest is growing fastest?

### 5.7 Suggested pitch flow (10 slides)

| # | Slide | Message |
|---|---|---|
| 1 | Title | AI-powered competitive intelligence on Snowflake |
| 2 | The problem | Competitive tracking is manual, late and incomplete |
| 3 | The idea | Public signals in, decisions out, every day |
| 4 | How it works | Six layers: collect, land, model, enrich, serve, act |
| 5 | What you see | Dashboard, chat, alerts, weekly digest |
| 6 | The AI | Sentiment, themes, extraction, summaries, all inside Snowflake |
| 7 | Automation | No manual steps from change to notification |
| 8 | Security and compliance | Public data only, data stays in your account |
| 9 | Plan and proof of concept | `[6-8 weeks]`, one business unit, `[3-5]` competitors |
| 10 | Ask and next step | Agree scope and competitor list for the proof of concept |

### 5.8 Proof-of-concept offer

- **Scope**: `[client business unit]`, `[3-5]` competitors, 3 source types.
- **Duration**: `[6-8 weeks]`.
- **Outcome**: live daily feed, enriched tables, one dashboard, one alert, one weekly digest.
- **Success metrics** (agree with the client): hours of manual tracking removed per week `[__]`, time from competitor change to awareness `[__]`, number of priority questions answerable in self-service `[__]`.
- **Commercials**: `[fixed price / T&M]`, Snowflake consumption estimated at `[__]` credits per month.

### 5.9 Likely objections

| Objection | Answer |
|---|---|
| Is scraping legal? | We collect only public data, respect robots.txt and site terms, and use official APIs or licensed feeds where a site disallows collection. |
| Can we trust the AI? | Labels come from a fixed list, a sample is reviewed by your team, and every insight links back to its source record. |
| What will it cost to run? | AI runs only on new data, and a resource monitor caps monthly spend. |
| We already have a BI tool | This feeds it. The tables are plain Snowflake tables your BI tool can read. |
| What if a source breaks? | Each source is isolated; a failure raises an alert and does not stop the others. |

---

## 6. Next steps

1. Confirm the first client, their competitor list and top five questions.
2. Finish the scraper core and the first three connectors.
3. Create the Snowflake raw table, typed tables and enrichment tasks.
4. Build the dashboard and one alert for the demo.
5. Turn section 5.7 into the pitch deck.
