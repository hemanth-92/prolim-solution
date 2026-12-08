-- Raw landing layer. Run inside the target database (`ci-scraper sf-setup` does this).
-- Idempotent: safe to re-run.

CREATE SCHEMA IF NOT EXISTS RAW
  COMMENT = 'Landing zone: scraper output exactly as collected';

-- JSON-lines files written by the scraper (one record per line).
CREATE FILE FORMAT IF NOT EXISTS RAW.JSONL_FORMAT
  TYPE = JSON
  STRIP_OUTER_ARRAY = FALSE
  COMMENT = 'One JSON object per line';

-- Internal stage the scraper PUTs files into before COPY INTO.
CREATE STAGE IF NOT EXISTS RAW.LANDING
  FILE_FORMAT = RAW.JSONL_FORMAT
  COMMENT = 'records/<client_id>/<run_id>[__<source_id>].jsonl.gz';

-- Every scraped record, every source, every client. Source-specific fields live in PAYLOAD.
CREATE TABLE IF NOT EXISTS RAW.RECORDS (
    CLIENT_ID     STRING        NOT NULL COMMENT 'Client project, e.g. dishtv',
    SOURCE_ID     STRING        NOT NULL COMMENT 'Source id from the client config',
    SOURCE_TYPE   STRING        NOT NULL COMMENT 'Connector type, e.g. google_play_reviews',
    COMPETITOR    STRING        NOT NULL COMMENT 'Competitor id, or market',
    RECORD_TYPE   STRING        NOT NULL COMMENT 'review | app_stats | web_page | news | ...',
    RECORD_KEY    STRING        NOT NULL COMMENT 'Natural key inside the source',
    PAYLOAD       VARIANT       NOT NULL COMMENT 'Source-specific fields',
    URL           STRING,
    SCRAPED_AT    TIMESTAMP_TZ  NOT NULL,
    RUN_ID        STRING        NOT NULL,
    CONTENT_HASH  STRING        NOT NULL COMMENT 'sha256 of the canonical payload; drives change detection',
    SOURCE_FILE   STRING        COMMENT 'Stage file the row was loaded from',
    LOADED_AT     TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
)
CLUSTER BY (CLIENT_ID, TO_DATE(SCRAPED_AT))
COMMENT = 'Append-only scraper output; dedupe and typing happen downstream';

-- One row per scraper run per client.
CREATE TABLE IF NOT EXISTS RAW.RUNS (
    RUN_ID          STRING        NOT NULL,
    CLIENT_ID       STRING        NOT NULL,
    STARTED_AT      TIMESTAMP_TZ,
    FINISHED_AT     TIMESTAMP_TZ,
    FREQUENCY       STRING,
    DRY_RUN         BOOLEAN,
    TOTAL_RECORDS   NUMBER,
    FAILED_SOURCES  NUMBER,
    SUMMARY         VARIANT       COMMENT 'Full run summary incl. per-source results',
    LOADED_AT       TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Scraper run log';

-- Competitor dimension, synced from configs/clients/<client>.yaml by `sf-load`.
CREATE TABLE IF NOT EXISTS RAW.COMPETITORS (
    CLIENT_ID      STRING  NOT NULL,
    COMPETITOR_ID  STRING  NOT NULL,
    NAME           STRING  NOT NULL,
    COMPETITOR_GROUP STRING COMMENT 'direct | substitute | free_alternative | market | ...',
    IS_CLIENT      BOOLEAN COMMENT 'the client''s own brand',
    WEBSITE        STRING,
    SORT_ORDER     NUMBER  COMMENT 'order in the config; drives fixed chart colours',
    UPDATED_AT     TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Competitors per client, as configured';

-- Data-quality check results, written by `sf-check` (one batch per run).
CREATE TABLE IF NOT EXISTS RAW.QUALITY_RESULTS (
    BATCH_ID     STRING NOT NULL,
    CHECK_NAME   STRING NOT NULL,
    SEVERITY     STRING,
    STATUS       STRING COMMENT 'PASS | WARN | FAIL | ERROR',
    VIOLATIONS   NUMBER,
    MESSAGE      STRING,
    CHECKED_AT   TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'History of data-quality check results';
